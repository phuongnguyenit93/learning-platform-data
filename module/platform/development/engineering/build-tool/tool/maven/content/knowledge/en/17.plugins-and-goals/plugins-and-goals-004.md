# Plugin Prefix and How Maven Finds the Corresponding Plugin

## 1. Concepts and Objectives

When running Maven commands such as:

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn compiler:compile
mvn exec:java
~~~

`help`, `dependency`, `compiler`, and `exec` are **plugin prefixes**; the part after the colon is a **goal** provided by the plugin. A prefix is a short name that Maven uses to locate the real plugin, not the full artifact name or a lifecycle phase.

For example:

~~~text
mvn help:effective-pom
     │        │
     │        └── goal = effective-pom
     └─────────── prefix = help
                  │
                  ▼
org.apache.maven.plugins:maven-help-plugin
                  │
                  ▼
       select plugin version
                  │
                  ▼
         execute goal
~~~

In this lesson under the **Plugins and Goals** group, you will:

- Distinguish plugin prefix, plugin artifact, plugin goal/Mojo, and lifecycle phase.
- Know how Maven maps `prefix:goal` to `groupId:artifactId:version:goal`.
- Understand the lookup order across the POM and `pluginGroups` metadata.
- Understand the roles of group-level `maven-metadata.xml`, `<pluginRepositories>`, and `pluginManagement`.
- Know how third-party plugins publish prefixes and how to avoid prefix collisions.
- Run a Maven + Java 17 example using both prefixes and full plugin coordinates.
- Distinguish prefix mapping errors, plugin version/artifact resolution errors, goal lookup errors, and lifecycle phase errors.
- Follow a concise troubleshooting workflow suitable for terminals, IDEs, and CI.

The primary scope is Maven 3.x with POM model 4.0.0. Plugin versions in examples are pinned for reproducibility; they are not assumed to be the latest versions.

## 2. Do Not Confuse Phase with Goal

| Term | Example | Role |
| --- | --- | --- |
| **Lifecycle phase** | `compile`, `test`, `package`, `install` | A stage Maven runs along a lifecycle. |
| **Plugin** | `maven-compiler-plugin` | Artifact providing build tasks. |
| **Goal/Mojo** | `compile`, `jar`, `effective-pom` | A specific operation of a plugin. |
| **Plugin prefix** | `compiler`, `jar`, `help` | CLI alias used to identify a plugin. |

Compare:

~~~bash
mvn compile
mvn compiler:compile
~~~

`mvn compile` runs up to the `compile` phase of the default lifecycle: Maven executes all goals bound to the required phases, such as processing resources before compilation. `mvn compiler:compile` **directly invokes the compile goal** of Maven Compiler Plugin; it does not automatically ensure goals in earlier phases have run.

Similarly:

~~~bash
mvn clean
mvn clean:clean
~~~

`clean` in the first command is a **phase** of the clean lifecycle, whereas `clean:clean` is a **goal** of Maven Clean Plugin. Simple projects may get the same result, but the orchestration mechanism is different.

And:

~~~bash
mvn package
mvn jar:jar
~~~

`package` traverses earlier phases so classes/resources are ready. Invoking `jar:jar` alone does not necessarily compile sources or generate resources. Therefore, a short command with a colon is not an arbitrary drop-in replacement for a lifecycle phase.

**Quick recognition rule:** a CLI token like `package` typically refers to a phase, whereas `jar:jar` requests a plugin goal. A single plugin can have **multiple goals**, all sharing the same prefix.

## 3. Common Prefixes and Real Plugin Coordinates

| Prefix:goal | groupId:artifactId | Goal |
| --- | --- | --- |
| `help:effective-pom` | `org.apache.maven.plugins:maven-help-plugin` | `effective-pom` |
| `help:describe` | `org.apache.maven.plugins:maven-help-plugin` | `describe` |
| `dependency:tree` | `org.apache.maven.plugins:maven-dependency-plugin` | `tree` |
| `compiler:compile` | `org.apache.maven.plugins:maven-compiler-plugin` | `compile` |
| `resources:resources` | `org.apache.maven.plugins:maven-resources-plugin` | `resources` |
| `jar:jar` | `org.apache.maven.plugins:maven-jar-plugin` | `jar` |
| `clean:clean` | `org.apache.maven.plugins:maven-clean-plugin` | `clean` |
| `surefire:test` | `org.apache.maven.plugins:maven-surefire-plugin` | `test` |
| `exec:java` | `org.codehaus.mojo:exec-maven-plugin` | `java` |

These examples show common mappings. `exec` belongs to **groupId `org.codehaus.mojo`**, not `org.apache.maven.plugins`. Its artifact name is **`exec-maven-plugin`**, not a mechanical guess like `maven-exec-plugin`.

A prefix does not necessarily identify a unique plugin in every environment. A custom plugin can publish a prefix colliding with another plugin; Maven uses project information and plugin group ordering to decide.

## 4. Three Ways to Invoke a Plugin Goal from the CLI

Taking the Help Plugin as an example, the same `effective-pom` goal can be invoked in three forms.

### 4.1. `prefix:goal` Form

~~~bash
mvn help:effective-pom -Doutput=effective-short.xml
~~~

Maven must **look up the mapping** `help` → plugin artifact, then select a plugin version.

### 4.2. `groupId:artifactId:goal` Form

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:effective-pom -Doutput=effective-ga.xml
~~~

No prefix lookup is needed because the plugin GA is specified explicitly. However, since no version is given, Maven still must **resolve the plugin version** according to project/repository configuration.

### 4.3. `groupId:artifactId:version:goal` Form

~~~bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pinned.xml
~~~

Both plugin and version are explicit. Maven skips prefix lookup and skips choosing a plugin version. However, the plugin POM/JAR and plugin dependencies must still be in the local cache or downloadable from an appropriate repository.

| CLI form | Skips prefix lookup? | Version pinned? |
| --- | --- | --- |
| `help:effective-pom` | No | Depends on POM/version resolution. |
| `org.apache.maven.plugins:maven-help-plugin:effective-pom` | Yes | Not specified on CLI. |
| `org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom` | Yes | Yes. |

**Using full coordinates is a great way to diagnose prefix issues.** If full coordinates work while `help:effective-pom` fails, inspect the POM, `pluginGroups`, and metadata rather than blaming Java code. Full coordinates still will not solve repository permission errors or non-existent goals for you.

## 5. Where Does Maven Actually Search for Prefixes?

When given a `foo:bar` token, Maven must find the plugin GA first. In Maven 3, a practical mental model is:

### Step 1 — Check plugins present in the effective POM

Maven can look for mappings among plugins declared in `<build><plugins>` or `<build><pluginManagement>` of the running project. Example POM fragment:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-help-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
~~~

When a project declares a plugin explicitly, Maven can use that information to identify the plugin and version. Parent POMs and active profiles can make the **effective POM** differ from the module's source POM file.

**Do not confuse:** `pluginManagement` manages plugin configuration/versions; it does not automatically execute every listed plugin. Whether a goal runs still depends on lifecycle bindings, plugin executions, or direct invocations.

### Step 2 — If not yet identified, check `pluginGroups`

Maven searches the configured plugin groupIds. Two groups commonly supported by default in Maven 3 are:

~~~text
org.apache.maven.plugins
org.codehaus.mojo
~~~

Maven **does not scan all of Maven Central by partial name match** when a user types an arbitrary prefix. It checks the relevant groupIds and their metadata.

### Step 3 — Read group-level metadata

For `org.apache.maven.plugins`, the metadata path is:

~~~text
org/apache/maven/plugins/maven-metadata.xml
~~~

On Maven Central, the URL looks like:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/plugins/maven-metadata.xml
~~~

This is **groupId-level metadata** used for prefix mapping, not the POM of an individual plugin.

### Step 4 — Use the prefix entry to get the artifactId

Inside the metadata, there may be:

~~~xml
<plugin>
    <name>Maven Help Plugin</name>
    <prefix>help</prefix>
    <artifactId>maven-help-plugin</artifactId>
</plugin>
~~~

The groupId is known from the group currently being searched: `org.apache.maven.plugins`. Maven combines them into:

~~~text
org.apache.maven.plugins:maven-help-plugin
~~~

If this group does not contain `foo`, Maven checks the next group. If no mapping is found across appropriate sources, the command fails with a prefix-not-found error.

### Step 5 — Resolve version, download plugin, and look up goal

Prefix mapping returns **GA**, which is not enough to execute. Maven still has to choose a plugin version, download the plugin artifact/POM/dependencies, read the goal list, and execute goal `bar`.

~~~text
CLI: mvn foo:bar
     │
     ▼
Search matching plugin in effective POM
     ├── found → groupId:artifactId
     └── not found
            │
            ▼
       Plugin groups in order
            │
            ▼
       Group-level maven-metadata.xml
            ├── found foo → groupId:artifactId
            └── not found → next group
                         │
                         └── no groups left → prefix lookup error

Have groupId:artifactId
      ↓
select version → download plugin → read goal descriptor → execute bar
~~~

The diagram shows **logical steps**, not complete pseudocode of Maven Resolver. Metadata caches, profiles, parent POMs, and Maven versions can affect certain details.

## 6. What Does Group-Level `maven-metadata.xml` Contain?

Here is an **abbreviated illustrative XML** of metadata for the official plugin group:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<metadata>
    <groupId>org.apache.maven.plugins</groupId>
    <plugins>
        <plugin>
            <name>Maven Help Plugin</name>
            <prefix>help</prefix>
            <artifactId>maven-help-plugin</artifactId>
        </plugin>
        <plugin>
            <name>Maven Compiler Plugin</name>
            <prefix>compiler</prefix>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</metadata>
~~~

The real file on a repository may contain many entries and differ in formatting. **Prefix metadata does not necessarily record plugin versions.**

### Distinguishing Metadata by Location

| Metadata level | Example path | Role |
| --- | --- | --- |
| **Group** | `org/apache/maven/plugins/maven-metadata.xml` | Maps `prefix → artifactId`. |
| **Artifact** | `org/apache/maven/plugins/maven-help-plugin/maven-metadata.xml` | Version information for the plugin artifact. |
| **Snapshot version** | `.../maven-help-plugin/1.0-SNAPSHOT/maven-metadata.xml` | Timestamped snapshot info if applicable. |

Maven 3 can cache remote metadata at:

~~~text
~/.m2/repository/org/apache/maven/plugins/maven-metadata-central.xml
~~~

Here `central` is a common **repository ID**. When using another repository manager, the cache file may be `maven-metadata-<repoId>.xml`. Local metadata created by `mvn install` may be named `maven-metadata-local.xml`. Maven can merge metadata sources to resolve mappings according to configuration.

**Do not manually edit cache files** to add a prefix. That is not a stable API and caches can be updated/overwritten. The right way is to fix group/repository configuration or build/publish the plugin and its metadata via the standard process.

### A Plugin Descriptor Is Not Group Metadata

Inside a Maven plugin JAR there is normally:

~~~text
META-INF/maven/plugin.xml
~~~

The plugin descriptor describes the prefix, goals/Mojos, parameters, and metadata needed to execute the plugin. Meanwhile, metadata at the **groupId path** serves the step of **locating the plugin from a prefix**. Do not confuse the two types of data.

~~~text
Group-level metadata  → which plugin artifact does the prefix map to?
Artifact/version info → which version/plugin JAR should be downloaded?
Plugin descriptor     → which goals and parameters does the plugin have?
~~~

## 7. Configuring `pluginGroups` in `settings.xml`

A third-party plugin not belonging to the two default groups may require declaring its groupId in Maven settings:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.0.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.0.0 https://maven.apache.org/xsd/settings-1.0.0.xsd">
    <pluginGroups>
        <pluginGroup>com.example.build</pluginGroup>
    </pluginGroups>
</settings>
~~~

This is a **structurally valid sample settings file**; the group `com.example.build` is **hypothetical** and provides no plugins by itself. Do not replace real settings with it and assume `mvn audit:check` will run.

Typical settings locations:

~~~text
~/.m2/settings.xml
<MAVEN_HOME>/conf/settings.xml
~~~

`-s` selects an alternate user settings file, e.g.:

~~~bash
mvn -s custom-settings.xml help:effective-pom
~~~

`custom-settings.xml` must exist and contain valid configuration. The `<pluginGroups>` element sits **directly under root `<settings>`**, not inside `<profile>`, `<activeProfiles>`, or POM `<project>`.

### Plugin Group Order Matters

User-configured groups can be searched **before** default groups. If multiple plugins publish the same prefix such as `clean`, prefix resolution may map to an unintended plugin. Therefore:

- Choose a distinct prefix, avoiding official prefixes like `clean`, `compiler`, and `help`.
- Limit adding untrusted plugin groups to shared settings.
- In CI, explicitly document plugin groups and POM versions for build reproducibility.
- For sensitive operations, prefer `groupId:artifactId:version:goal`.

## 8. How Does `pluginRepositories` Differ from `pluginGroups`?

**`pluginGroups`** answers "in which groupIds should prefixes be searched?" **`pluginRepositories`** answers "from which repositories should Maven download metadata and plugin artifacts?"

Example **POM fragment** specifying an internal plugin repository:

~~~xml
<pluginRepositories>
    <pluginRepository>
        <id>company-plugins</id>
        <url>https://repo.example.org/maven/plugins</url>
    </pluginRepository>
</pluginRepositories>
~~~

The `example.org` URL is **illustrative**, not a live repository. When an internal repository is needed, use the URL and credentials provided by your administrator.

| Configuration | Role |
| --- | --- |
| `<repositories>` | Source for project dependencies. |
| `<pluginRepositories>` | Source for Maven plugins and related metadata. |
| `<pluginGroups>` | GroupIds used for prefix lookup. |
| `<mirrors>` | Routes repository requests through a mirror/proxy repository manager. |
| `<servers>` | Authentication credentials matched by ID used by Maven. |

If Maven cannot download Help Plugin, **that does not mean** application library dependencies are broken. Plugin repositories and dependency repositories serve different purposes. Conversely, adding a groupId to `pluginGroups` when the repository lacks the corresponding plugin/metadata still will not make mapping succeed.

**Security note:** never put tokens into `pom.xml` or documentation; never share raw `settings.xml` or `mvn -X` logs without redacting secrets and internal URLs.

## 9. How Is a Prefix Determined When Developing a Plugin?

Maven Plugin Plugin has a convention for deriving prefixes from artifactIds:

- **Official Apache Maven plugins:** `maven-${prefix}-plugin`, e.g., `maven-help-plugin` → `help`.
- **Third-party plugins:** `${prefix}-maven-plugin`, e.g., `exec-maven-plugin` → `exec`.

Teams outside Apache Maven are recommended to use `${prefix}-maven-plugin`. The `maven-${prefix}-plugin` form is reserved for official Apache Maven plugins and should not be used to name custom plugins.

The naming convention is **how plugin development tools derive the prefix**, not a guarantee that Maven CLI automatically guesses every artifactId on a remote repository.

### Specifying `goalPrefix` Explicitly

A plugin author can configure Maven Plugin Plugin:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-plugin-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <goalPrefix>auditx</goalPrefix>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is only a **POM fragment for a Maven plugin development project**, not a POM for an application consuming the plugin. A plugin project needs `<packaging>maven-plugin</packaging>`, Mojo implementations, plugin tooling, and a valid packaging/publishing process.

If a plugin has prefix `auditx`, goal `check`, and fully published metadata, users can invoke `mvn auditx:check` once Maven finds the corresponding group. **Do not treat it as a built-in command** without an actual plugin.

### Full Coordinates Can Replace a Prefix

Suppose an illustrative plugin has coordinates:

~~~text
com.example.build:audit-maven-plugin:1.0.0
~~~

and goal `check`; the full command is:

~~~text
mvn com.example.build:audit-maven-plugin:1.0.0:check
~~~

This form **needs no prefix registration** for that invocation, though Maven must still locate/download the real plugin artifact and the plugin must provide the `check` goal.

## 10. Prefix Mapping and Plugin Version Are Two Separate Decisions

Even after resolving:

~~~text
help → org.apache.maven.plugins:maven-help-plugin
~~~

Maven still needs to know the **plugin version** if the CLI did not specify it.

For example, a parent POM can pin:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-help-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

`pluginManagement` manages plugins when used; it does not run goals automatically. When a project uses the plugin, Maven can pick up the version/configuration from this management entry.

**`dependencyManagement` is not equivalent to `pluginManagement`.** `dependencyManagement` manages project dependencies, not Maven Help/Compiler/Dependency Plugin versions.

If a version is not pinned in the invocation or POM/parent, Maven may fall back to other version sources, including repository metadata. Version selection then depends on configuration, environment, and Maven rules. For stable builds, pin critical plugin versions in the POM or use full coordinates.

## 11. Runnable Java 17 Example: Observing Prefix and Goal

### 11.1. Create the Project

Directory tree:

~~~text
plugin-prefix-demo/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── org/
                └── example/
                    └── learning/
                        └── App.java
~~~

Can be created via IDE or terminal. Bash example:

~~~bash
mkdir -p plugin-prefix-demo/src/main/java/org/example/learning
cd plugin-prefix-demo
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force -Path "plugin-prefix-demo\src\main\java\org\example\learning" | Out-Null
Set-Location plugin-prefix-demo
~~~

### 11.2. Complete POM

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.learning</groupId>
    <artifactId>plugin-prefix-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-help-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

`maven.compiler.release=17` locks the Java target. Compiler, JAR, and Help Plugin have explicit versions declared. Help Plugin is added to `<build><plugins>` to illustrate a project-declared plugin, which does not mean every project must declare Help Plugin before invoking it.

### 11.3. Java 17 Code

Create `src/main/java/org/example/learning/App.java`:

~~~java
package org.example.learning;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        int sum = 2 + 4;
        System.out.println("Plugin prefix demo: " + sum);
    }
}
~~~

No dependencies outside the JDK are used. The Java file, package, and class name match the directory structure.

### 11.4. Build, Run, and Verify stdout

Inside `plugin-prefix-demo/`:

~~~bash
mvn --version
java -version
mvn clean package
java -cp target/plugin-prefix-demo-1.0-SNAPSHOT.jar org.example.learning.App
~~~

**Exact stdout of the final Java command:**

~~~text
Plugin prefix demo: 6
~~~

Maven logs may print `BUILD SUCCESS` and plugin details; that is not the stdout of the `App` program. The POM does not declare `Main-Class` in the manifest, so use `java -cp` rather than expecting `java -jar` to run by default.

### 11.5. Invoking the Same Goal Two Ways

~~~bash
mvn help:effective-pom -Doutput=effective-short.xml
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-full.xml
~~~

Both invoke the `effective-pom` goal of Maven Help Plugin and write XML reports to separate files. Command 1 uses a prefix; command 2 explicitly names the plugin and version. The two files do not need to be asserted byte-identical in every environment; check the build model and plugin versions.

### 11.6. Using `help:describe`

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail=true
~~~

This command **does not compile** the application. It asks Help Plugin to describe the `compile` goal of Compiler Plugin, including supported parameters/properties.

Compare:

~~~bash
mvn compile
mvn compiler:compile
mvn org.apache.maven.plugins:maven-compiler-plugin:3.13.0:compile
~~~

The first command is a lifecycle phase; the latter two directly invoke the compiler goal. In a real project, the direct goal may skip resource generation and earlier phases that the lifecycle executes.

### 11.7. A Real Third-Party Plugin

Maven Exec Plugin has:

~~~text
groupId    = org.codehaus.mojo
artifactId = exec-maven-plugin
prefix     = exec
goal       = java
~~~

After `mvn package` has compiled classes, you can run:

~~~bash
mvn org.codehaus.mojo:exec-maven-plugin:3.3.0:java -Dexec.mainClass=org.example.learning.App
~~~

Line printed by Java code on success:

~~~text
Plugin prefix demo: 6
~~~

That is not the entirety of Maven's log; Exec Plugin may print additional info. The matching shorthand form:

~~~bash
mvn exec:java -Dexec.mainClass=org.example.learning.App
~~~

The `org.codehaus.mojo` group is among those supported by default in Maven 3, yet the plugin/version must still be downloadable. Full coordinates are beneficial when avoiding prefix collisions or choosing a version different from the environment default.

## 12. Plugin Prefix Collisions: Why Are They Dangerous?

Suppose two **hypothetical** plugins:

~~~text
com.example.build:audit-maven-plugin
org.example.tools:audit-maven-plugin
~~~

both publish the `audit` prefix. Settings contain:

~~~xml
<pluginGroups>
    <pluginGroup>com.example.build</pluginGroup>
    <pluginGroup>org.example.tools</pluginGroup>
</pluginGroups>
~~~

Group lookup order and plugin declarations in the POM can cause the same `audit:check` command to point to different plugins on two machines. Users cannot be certain a short command selects the same artifact if settings/group metadata differ.

Avoid:

- Publishing prefixes colliding with `clean`, `compiler`, `jar`, `help`, or widely used plugin prefixes.
- Adding unvetted plugin groups to shared settings.
- Relying on implicit versions for critical build/release operations.

Prefer:

- Pinning versions in the POM/parent.
- Checking plugin GA and version in Maven logs.
- Using `groupId:artifactId:version:goal` when you need certainty about which plugin runs.

## 13. Three Commonly Confused Error Categories

### 13.1. Prefix Not Found

A typical error looks like:

~~~text
No plugin found for prefix 'auditx' in the current project
and in the plugin groups ...
~~~

This is a **representative excerpt**, not a fixed stack trace. Possible causes:

- Typo in prefix.
- Plugin is not configured in the project and its groupId is not in `pluginGroups`.
- Group-level metadata has not published the mapping or is corrupted.
- Plugin repository is not configured properly.
- Mirror, proxy, permissions, or metadata download failed.
- Plugin has not been installed/deployed with appropriate metadata.

Try full coordinates of a **known real plugin**, and inspect the POM, settings, and group metadata. Do not randomly add arbitrary groupIds to guess the plugin.

### 13.2. GA Found, But Plugin Cannot Be Downloaded

If Maven knows the plugin coordinates/version yet cannot retrieve the artifact, it is a **plugin artifact/version resolution** failure. Check:

1. Does the plugin version exist?
2. Do `pluginRepositories`/mirrors point to the right repository?
3. Do settings credentials match the repository ID?
4. Is offline mode `-o` enabled while the cache lacks the file?
5. Does the repository policy allow that release/snapshot?

Using full coordinates does not fix HTTP 401/403, timeouts, wrong repositories, or unpublished plugins.

### 13.3. Plugin Downloaded, But Goal Does Not Exist

An intentionally wrong command:

~~~bash
mvn compiler:not-a-real-goal
~~~

Maven can locate Compiler Plugin, yet the goal `not-a-real-goal` does not exist. This is **not a prefix error**.

View the real goal list with:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Ddetail=true
~~~

or describe the compile goal specifically:

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail=true
~~~

### 13.4. Invalid Lifecycle Phase

~~~bash
mvn compilee
~~~

`compilee` has no colon and is not a valid lifecycle phase; the error belongs to **phase recognition**. The command:

~~~bash
mvn compiler:compilee
~~~

instead asks to resolve the `compiler` prefix and then find the `compilee` goal—a **goal lookup** error once the prefix resolves.

## 14. Ordered Troubleshooting Workflow

When a `prefix:goal` command fails to run:

1. **Confirm exact command, POM, and Maven/JDK:** run `mvn --version`, check `-f`, Maven Wrapper, and IDE settings.
2. **Distinguish phase vs. goal:** is there a `:`? Are the prefix and goal spelled right?
3. **Find the real plugin coordinates:** groupId, artifactId, version from reliable plugin documentation.
4. **Try full coordinates** with a known-existing goal to isolate prefix lookup.
5. **Inspect the effective POM:** what plugins are configured in `build/plugins`, `pluginManagement`, parents, and profiles?
6. **Check actual settings:** `pluginGroups`, `pluginRepositories`, mirrors, server IDs, and `-s` file if used.
7. **Check group metadata:** does the repository have `maven-metadata.xml` containing the proper prefix mapping?
8. **Check plugin version/artifact:** is the plugin published, downloadable, and compatible with Maven/JDK?
9. **Check goal descriptor:** run `help:describe` for the right goal and version.
10. **When needed, run `mvn -X ...`** while redacting secrets/internal URLs before sharing logs.

Useful diagnostic commands:

~~~bash
mvn --version
mvn help:effective-pom -Doutput=effective.xml
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail=true
mvn -X help:effective-pom
~~~

`-X` is for debugging only; logs may contain sensitive details. Never hand-edit metadata/cache in `~/.m2/repository` to "fix" a prefix.

## 15. Symptoms and Accurate Diagnosis

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `help:effective-pom` fails on only one machine. | Different Maven, settings, cache, mirror, or repository. | Compare invocation, POM, effective settings, and plugin logs. |
| `dependency:tree` fails even though dependencies exist. | Dependency Plugin has not been downloaded. | Check `pluginRepositories` and network. |
| Custom `audit:check` is not recognized. | Missing group lookup or prefix metadata. | Inspect `pluginGroups`/POM/publish status; try full coordinates. |
| `compiler:compile` runs but lacks resources. | Direct goal does not run the full lifecycle. | Use `mvn compile` or `mvn package`. |
| `jar:jar` produces a JAR missing classes. | Compiled classes were not built before packaging goal. | Run standard lifecycle and check `target/classes`. |
| Prefix invokes an unexpected plugin. | Prefix collision or different settings/POM. | Check GA/version, use full coordinates. |
| Plugin version changes unexpectedly. | Different parent/pluginManagement or version resolution. | Pin version and inspect effective POM. |
| Plugin downloaded yet goal reports error. | Goal unsupported by plugin or misconfigured. | Run `help:describe` and read goal docs. |
| Command reports non-existent phase. | Misspelled phase or syntax confusion. | Distinguish `mvn compile` from `mvn compiler:compile`. |
| HTTP 401/403 when downloading plugin. | Permissions or mismatched server ID. | Check settings and credentials securely. |
| Offline build missing plugin. | Plugin/dependencies not yet cached. | Populate cache or use appropriate network access. |

## 16. Exercises and Self-Check

### Exercise A — Classify Commands

Given the commands:

~~~bash
mvn compile
mvn compiler:compile
mvn package
mvn jar:jar
mvn help:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
~~~

**Answer:** `compile` and `package` without colons are phases. The remaining four invoke plugin goals. `help:effective-pom` uses a prefix; the last explicitly specifies groupId/artifactId/version.

### Exercise B — Hands-On with Java 17

1. Create `plugin-prefix-demo` from Section 11.
2. Build with `mvn clean package` and run Java; verify stdout `Plugin prefix demo: 6`.
3. Invoke `help:effective-pom` using both prefix and full coordinates; explain the different resolution steps.
4. Use `help:describe` to inspect the parameters of the compile goal.
5. Run `mvn compiler:compile` and explain why it is not synonymous with `mvn compile`.
6. Inspect group metadata at `org/apache/maven/plugins/maven-metadata.xml`; locate the mapping `help → maven-help-plugin`.
7. Use a pinned version of Exec Maven Plugin to run `App`, distinguishing Java stdout from plugin logs.
8. Explain why CI should pin plugin versions.

### Exercise C — Custom Plugin

Suppose an organization writes plugin `com.example.build:audit-maven-plugin:1.0.0` with goal `check`.

- What is the reasonable default prefix by naming convention?
- Why will declaring `pluginGroups` alone without publishing the plugin still fail to run?
- Where must `pluginRepositories` point when the plugin resides in an internal repository?
- What mapping does group-level metadata need?
- Which command bypasses prefix lookup?
- Why should you avoid hijacking the `clean` prefix?

**Illustrative command, run only when the artifact/goal actually exists:**

~~~text
mvn com.example.build:audit-maven-plugin:1.0.0:check
~~~

### Self-Evaluation Questions

1. Is `plugin prefix` an artifactId or a goal name?
2. Does Maven automatically scan every artifact on Maven Central when given an unfamiliar prefix?
3. How do group metadata and plugin descriptors differ in function?
4. Can you invoke a goal of a plugin not declared in the POM?
5. How do `pluginGroups` and `pluginRepositories` differ?
6. Using GA without a version still requires what resolution?
7. Why does `dependencyManagement` not manage build plugins?
8. Does `mvn compiler:compile` guarantee `process-resources` runs?
9. If the plugin downloads successfully yet the goal does not exist, at which layer should you investigate?
10. When should you use full coordinates instead of a prefix?

## 17. Summary

**A plugin prefix is an alias that helps Maven find a plugin artifact before invoking a goal**, not a lifecycle phase name or plugin version. Maven can check plugins in the project, then search **pluginGroups** and **group-level metadata** to map the prefix to `groupId:artifactId`. Finally, Maven selects a version, downloads the plugin, reads the goal list, and executes the goal.

~~~text
CLI phase or plugin goal?
    ↓
If goal: prefix → plugin GA?
    ↓
Which plugin version?
    ↓
Which repository provides the plugin?
    ↓
Does the plugin have that goal?
    ↓
Did the goal succeed?
~~~

For important builds, **pin plugin versions**, control plugin sources, and use `groupId:artifactId:version:goal` when you need to eliminate ambiguity. When encountering an error, pinpoint the exact failing step instead of randomly altering the POM, settings, or cache.

## Official Documentation

- Apache Maven — Introduction to Plugin Prefix Resolution: https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html
- Apache Maven — Maven Metadata: https://maven.apache.org/repositories/metadata.html
- Apache Maven — Settings Reference: https://maven.apache.org/settings.html
- Apache Maven — Guide to Developing Java Plugins: https://maven.apache.org/guides/plugin/guide-java-plugin-development.html
- Apache Maven — Introduction to Plugins: https://maven.apache.org/guides/introduction/introduction-to-plugins.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Maven Help Plugin — `help:describe`: https://maven.apache.org/plugins/maven-help-plugin/describe-mojo.html
- Apache Maven — Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
