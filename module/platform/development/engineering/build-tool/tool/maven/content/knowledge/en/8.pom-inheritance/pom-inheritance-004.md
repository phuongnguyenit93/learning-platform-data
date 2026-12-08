# Maven Parent POM: `relativePath` and Locating Parents from Filesystem or Repository

## 1. The Problem to Solve

In Maven, a child project can declare `<parent>` to **inherit configuration** from a parent POM: Java version, properties, `dependencyManagement`, `pluginManagement`, build configuration, and inheritable elements. Before Maven knows the child project's full configuration, it must **locate, read, and validate the right parent POM**.

`<relativePath>` is a hint telling Maven to look for the parent POM file in the **checkout on the current machine**. If no matching POM is found at that path, Maven can resolve the parent by its `groupId:artifactId:version` coordinates via the **local Maven repository** and **remote repositories**. Thus, you need to understand file paths, Maven coordinates, and resolution order alike.

This lesson focuses on Maven **3.x**, with dedicated notes on differences in Maven 4. The complete example uses Java 17+ and a parent–child project buildable on Windows, Linux, or macOS.

After this lesson, you will be able to:

1. Explain why omitting `relativePath` means something different from `<relativePath/>`.
2. Choose the right parent path in nested or sibling directory layouts.
3. Understand why Maven only accepts a local POM when **its coordinates match** `<parent>`.
4. Distinguish resolving a parent from the workspace, the `~/.m2/repository` cache, and remote repositories.
5. Build and inspect a POM inheritance project yourself, resolving `Non-resolvable parent POM` or `parent.relativePath` warnings.

## 2. What Information Declares a Parent?

A child POM typically includes a fragment:

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

The three fields **`groupId`, `artifactId`, `version`** specify *which parent* is required. `relativePath` specifies *where to try looking for that parent file on the filesystem*. It does not replace those three coordinates. When Maven reads a POM at the hinted location, the POM in that file must have matching coordinates; merely having the filename `pom.xml` is not enough.

In typical Maven projects, the parent POM uses **`<packaging>pom</packaging>`** because its purpose is managing the model and configuration rather than producing a JAR from root sources. Child projects can use `jar`, `war`, or other packaging as needed.

**Difference from a dependency:** `<parent>` is for *build model inheritance*. A dependency inside `<dependencies>` adds a library for the program. Maven must resolve the parent very early to construct the **effective POM**; a parent is not resolved like an ordinary runtime library.

## 3. Parent Resolution Algorithm in Maven 3.x

For common cases in **Maven 3**, you can visualize the flow as:

~~~text
Maven reads child POM
       |
       v
Read <parent>: groupId, artifactId, version
       |
       v
Does relativePath have a value?
       | yes                        | empty
       v                            v
Try POM at relative path       Skip filesystem parent
on the filesystem              lookup step
       |
       v
Does POM exist and GAV match?
       | yes            | no
       v                |
Accept parent           v
from local file     Look up parent by coordinates
                        |
                        v
                 Local Maven repository
                        |
                        v (if missing or update needed)
                 Configured remote repositories
                        |
                        v
                 Read parent / report error
~~~

This diagram shows the **typical Maven 3 precedence order**, not every internal resolver detail across every Maven version or reactor configuration. The crucial point: **`relativePath` does not force Maven to accept a POM with mismatched coordinates**. If the file at that path is missing or its GAV does not match, Maven falls back to looking it up by coordinates through the repository mechanism; if resolution fails, the build stops.

Locations to distinguish:

| Lookup Location | Nature | How to Recognize |
| --- | --- | --- |
| `relativePath` path | File inside source checkout; e.g., `../pom.xml` | Can easily shift when checking out or moving projects |
| **Local Maven repository** | Installed or downloaded artifact store; default `~/.m2/repository` | Parent file sits under a path derived from groupId/artifactId/version |
| **Remote repository** | Network-accessible Maven repository (Maven Central, org repo, mirror...) | May require repository config, authentication, or proxy |

**`~/.m2/repository` is not the same concept as `relativePath`.** Pointing to a POM directly in the workspace is a choice suited to developing within one checkout. The local repository is a Maven artifact cache/store that works even when the parent's source is not on the machine.

### What to Know About Maven 4

Official Maven documentation explicitly notes: in **Maven 3**, `<relativePath/>` skips filesystem parent lookup and resolves via repositories; **Maven 4** also adds the capability to look up parents across projects in the build/reactor. Therefore, the detailed descriptions below target Maven 3.x; do not assume Maven 4's internal order is identical. Always check the version with `mvn -version`.

## 4. Three Ways to Write `relativePath` and Their Different Outcomes

### 4.1. Omitting the `relativePath` element completely

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

In **Maven 3**, omitting `relativePath` means Maven uses the **default value `../pom.xml`**. Maven looks for a POM in the parent directory of the directory containing the child POM. If that file has matching coordinates, Maven uses it as the parent immediately; otherwise, Maven resolves via repositories.

Typical layout:

~~~text
training-parent/
├── pom.xml                # parent
└── app/
    ├── pom.xml            # child, defaults to ../pom.xml
    └── src/main/java/
~~~

Here `../pom.xml` is resolved **from the location of `app/pom.xml`**, not from the terminal's current working directory.

### 4.2. Declaring an explicit `relativePath`

When the parent directory **is not directly above the child project**, specify the proper path. Example:

~~~text
workspace/
├── parent-config/
│   └── pom.xml
└── application/
    └── pom.xml
~~~

In `application/pom.xml`:

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <relativePath>../parent-config/pom.xml</relativePath>
</parent>
~~~

Maven checks the POM at `workspace/parent-config/pom.xml`. Ensure the GAV in that file matches `<parent>`. The path can climb multiple levels, e.g., `../../build/parent/pom.xml`, as long as it resolves to the intended POM file.

**The relative path does not depend on which directory you run `mvn` from.** If you invoke `mvn -f application/pom.xml validate` inside `workspace/`, `relativePath` is still evaluated relative to `application/pom.xml`.

### 4.3. Empty `relativePath`: `<relativePath/>`

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <relativePath/>
</parent>
~~~

In **Maven 3**, an empty element means **do not use a filesystem parent hint**; Maven resolves the parent by coordinates from repositories. Writing `<relativePath></relativePath>` also has empty content, though the self-closing `<relativePath/>` form is clearer.

This form is useful for **independently published parents**, such as a framework, organization, or shared build parent POM. You want the released parent matching `groupId:artifactId:version`, avoiding accidentally reading an unrelated `../pom.xml`.

Key point to remember: **empty is different from omitted**. Omitted = try `../pom.xml`. Empty = skip that step in Maven 3.

| Syntax inside `<parent>` | Maven 3 Filesystem Lookup | When Appropriate |
| --- | --- | --- |
| No `relativePath` | `../pom.xml` | Parent sits in the directory directly above |
| `<relativePath>../pom.xml</relativePath>` | `../pom.xml` | Wanting to write the default explicitly |
| `<relativePath>../parent-config/pom.xml</relativePath>` | Custom path | Parent is in a sibling or multi-level location |
| `<relativePath/>` | Skips this step | Parent must be resolved via repository |

## 5. Complete Example: Parent Directly Above Child

This example illustrates a **parent on the filesystem**. You do not need to install the parent into `~/.m2/repository` before building the child if a valid parent file sits in the expected location.

### 5.1. Project Structure

~~~text
training-parent/
├── pom.xml
└── app/
    ├── pom.xml
    └── src/
        └── main/
            └── java/
                └── org/
                    └── example/
                        └── Main.java
~~~

### 5.2. Parent POM: `training-parent/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The parent sets the Java version via `maven.compiler.release` and the Compiler Plugin version. These build configurations can be inherited by the child project. Because the parent has `packaging=pom`, the parent itself does not produce a JAR by default.

This root example **does not declare `<modules>`**: child inheritance still works even though the parent is not an aggregator. This highlights that inheritance is a relationship declared by `<parent>` in the child.

### 5.3. Child POM: `training-parent/app/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.example.training</groupId>
        <artifactId>training-parent</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>demo-app</artifactId>
    <packaging>jar</packaging>
</project>
~~~

Here the child **does not declare its own `groupId` and `version`**, because those two values are inherited from the parent. The child artifact will have coordinates `org.example.training:demo-app:1.0.0`. The parent is found via the default `../pom.xml`, pointing to `training-parent/pom.xml`.

### 5.4. Source Code: `training-parent/app/src/main/java/org/example/Main.java`

~~~java
package org.example;

public class Main {
    public static void main(String[] args) {
        System.out.println("Parent resolved; Java 17 build OK");
    }
}
~~~

This is a complete Java program. Use **JDK 17+**, Maven 3.x with repository access if plugins are not yet cached. Inside **`training-parent/`**, run:

~~~bash
java -version
javac -version
mvn -version
mvn -f app/pom.xml clean package
java -cp app/target/demo-app-1.0.0.jar org.example.Main
~~~

**Stdout of the Java execution line (excluding Maven logs):**

~~~text
Parent resolved; Java 17 build OK
~~~

Explanation of results:

1. Maven reads `app/pom.xml` and looks up `../pom.xml` — the parent file in the same checkout.
2. Maven confirms the parent's GAV is `org.example.training:training-parent:1.0.0`, matching `<parent>`.
3. The child inherits properties and Compiler Plugin configuration; the `compile` phase compiles `Main.java` targeting Java 17.
4. The `package` phase produces `app/target/demo-app-1.0.0.jar`. Because the example does not declare `Main-Class` in the manifest, the run command uses `java -cp` with the full main class name instead of `java -jar`.

**The result does not depend on whether the parent has been `mvn install`ed**, as long as the parent file is present at the appropriate path and required plugins can be downloaded. Having the parent in the workspace does not mean Maven builds all sources of an aggregator; this example only builds the child specified by `-f`.

## 6. Experimenting with Switching from a Local Path to a Repository

Assume we keep the same parent–child structure above. Perform two separate steps to see the difference.

### 6.1. Install the Parent POM into the Local Maven Repository

In `training-parent/`, run:

~~~bash
mvn -f pom.xml install
~~~

For a parent with `packaging=pom` and no modules, the `install` phase places the POM (and related metadata) into the local repository. Under default configuration, the POM file will reside at a path like:

~~~text
~/.m2/repository/org/example/training/training-parent/1.0.0/training-parent-1.0.0.pom
~~~

On Windows, the default repository directory is `C:\Users\<account-name>\.m2\repository`. If `settings.xml` specifies a custom `<localRepository>` or the Maven command passes an option overriding the repository path, the actual path may differ. This is the **installed POM artifact**, not the original file at `training-parent/pom.xml`.

### 6.2. Edit Only the Child's `<parent>` Fragment

In `app/pom.xml`, use:

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
    <relativePath/>
</parent>
~~~

This is a replacement fragment **inside the child POM**, not a complete new POM file. Now Maven 3 **does not use `../pom.xml` to locate the parent** and instead resolves it by coordinates via the repository. If parent 1.0.0 was properly `install`ed into the local repository, the commands:

~~~bash
mvn -f app/pom.xml clean package
java -cp app/target/demo-app-1.0.0.jar org.example.Main
~~~

still succeed, and stdout remains:

~~~text
Parent resolved; Java 17 build OK
~~~

This demonstrates that **the same GAV can be resolved from two different sources**. If the parent has not been installed, Maven will try searching configured remote repositories; with the illustrative GAV `org.example.training:training-parent:1.0.0`, do not assume a real artifact exists on Maven Central.

To verify repository impact even more clearly, you can use an isolated local repository via `-Dmaven.repo.local=...` or a clean environment. Doing so also changes where Maven caches plugins, so ensure plugins or network access are available. Do not delete your entire `~/.m2/repository` just to test a lesson.

### 6.3. Why Must a Parent POM Be Installed/Deployed When Using Repositories?

If a child requests its parent via a repository, Maven must find a **POM artifact matching the coordinates and version**. If the parent file only exists in a source checkout that is neither at the configured `relativePath` nor installed/published, Maven 3 will fail to resolve it.

- **`mvn install`** on the parent: puts the POM into the **local repository of the current build machine**.
- **`mvn deploy`** on the parent: publishes the POM to the configured **remote repository** so teammates and CI can download it.
- **Building in the same checkout** with an accurate `relativePath`: Maven can use the parent file directly without publishing it beforehand.

A POM installed on a developer's machine **does not automatically exist** on CI or other machines. If a project must build independently of the parent's source checkout, ensure the parent POM is retrievable from a repository accessible to all environments and published at the appropriate version.

## 7. Resolving via Local Repository and Remote Repositories

When Maven cannot resolve the parent from the filesystem, the resolver must find the POM artifact by coordinates:

~~~text
org.example.training:training-parent:1.0.0
                  |
                  v
Local Maven repository (~/.m2/repository)
                  |
             if absent
                  v
Configured remote repositories/mirrors
                  |
         valid POM artifact found?
             | yes       | no
             v           v
          Cache and     Non-resolvable
          use parent    parent POM
~~~

This is an **overview flow**; metadata update checks, caching, and SNAPSHOT handling depend on Maven version, repository policies, and settings.

The **local repository** defaults to `~/.m2/repository`, with a directory structure based on groupId/artifactId/version. It can hold parents installed via `mvn install` or downloaded from a server. When a parent is a cached **release**, Maven can reuse the cached copy; a fixed release version does not cause Maven to automatically detect edits you just made to a parent source file outside the workspace.

**Remote repositories** may include Maven Central and organization-internal repositories. Custom internal parents generally do not exist on Central; they must be published to an internal managed repository or otherwise made accessible.

### 7.1. Configuring Repositories via `settings.xml`

In Maven 3, user settings typically live at `~/.m2/settings.xml`; on Windows, inside the `.m2` directory under the user profile. The configuration below only illustrates an internal repository. The URL `repo.example.org` is an **example address**, not a live server:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>internal-releases</id>
            <repositories>
                <repository>
                    <id>internal-releases</id>
                    <url>https://repo.example.org/maven/releases</url>
                </repository>
            </repositories>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>internal-releases</activeProfile>
    </activeProfiles>
</settings>
~~~

The file above is a **standalone settings example**; when applying it, merge it into your existing `settings.xml` to avoid overwriting other settings. A repository profile only takes effect when **activated**. Enterprises may use a mirror/repository manager instead of declaring individual repositories directly.

Credentials (if any) belong in the `<servers>` section of settings with an ID matching the repository/mirror, protected under proper secrets management; **never put passwords directly into committed POMs**. If a parent fails to download, check not only GAV and URL, but also active profiles, mirrors, proxies, authentication, and permissions.

**A note on bootstrap ordering:** Maven must resolve the parent in order to construct the child's effective POM; you cannot expect a repository setting inherited **solely from that still-unloaded parent** to "bootstrap" downloading the parent itself. When relying on a private repository, initial environment/build settings (such as an active settings profile or mirror) must suffice to locate the parent.

### 7.2. Offline Mode, SNAPSHOTs, and Release Versions

- `mvn -o -f app/pom.xml validate` enables **offline mode**: does not fetch new parents from remotes. The command only succeeds if required artifacts/plugins are already in the local repository or the parent is resolved via a valid local path.
- `mvn -U -f app/pom.xml validate` forces Maven to check for updates, particularly regarding SNAPSHOTs and remote check states. It **does not** fix wrong `groupId/artifactId/version` coordinates or publish a missing parent.
- `1.0.0-SNAPSHOT` has different metadata/checksum update rules than a `1.0.0` release. If the parent's content changes while keeping an already-published release version, the proper fix is to **publish a new version and update the child**, rather than overwriting an immutable release.
- `-Dmaven.repo.local=<path>` only changes the **local repository** for that Maven invocation; it does not alter `relativePath` or parent coordinates.

## 8. Inheritance and Aggregation Are Two Different Relationships

**Inheritance** is declared in the **child** POM via `<parent>`. It explains why the child receives properties, `dependencyManagement`, `pluginManagement`, and build settings from the parent. That is the relationship `relativePath` supports.

**Aggregation** is declared in the **root** POM via `<modules>`; it tells Maven which modules belong to the same **reactor build**. A root POM can serve as both parent and aggregator, though **it is not mandatory**.

Example of an aggregator:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>app</module>
    <module>common</module>
</modules>
~~~

This is a fragment in the root POM. If each module declares its own parent or configuration, the reactor can still build all modules when run from the root. However:

- Simply adding `<modules>` at the root **does not automatically create an inheritance relationship** in child POMs.
- Simply adding `<parent>` in a child POM **does not automatically make the root build the child** when running `mvn package` at a root without `<modules>`.
- `<relativePath>` is the path from **child to parent POM** for inheritance; it is not a replacement for `<module>`, nor is it used to declare library dependencies.

The example in section 5 has no `<modules>` and still builds the child with `mvn -f app/pom.xml clean package`, proving that inheritance works independently of aggregation.

## 9. Cases Where Path and Coordinates Do Not Match

### Case A: POM Exists at the Path, but Version Is Wrong

The child requests:

~~~xml
<parent>
    <groupId>org.example.training</groupId>
    <artifactId>training-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

However, `../pom.xml` actually declares `<version>2.0.0</version>`. Maven **must not arbitrarily pick 2.0.0** just because the file sits at that path: it needs parent 1.0.0. Depending on the Maven version, the log may warn `'parent.relativePath' points at wrong local POM` before trying repositories.

If you truly want 2.0.0, update `<parent><version>2.0.0</version>` and verify compatibility. If the project requires 1.0.0, place the matching local POM there or ensure 1.0.0 exists in a repository. Do not randomly alter `relativePath` to "hide" a version mismatch.

### Case B: Path Points to the Wrong POM

Directory tree:

~~~text
workspace/
├── pom.xml                   # a different aggregator
├── parent-config/pom.xml     # desired parent
└── application/pom.xml       # child
~~~

If the child omits `relativePath`, the default `../pom.xml` points to `workspace/pom.xml`. That file may have a different GAV than the desired parent; Maven warns and falls back to repository lookup. The proper fix is:

~~~xml
<relativePath>../parent-config/pom.xml</relativePath>
~~~

provided the GAV in `parent-config/pom.xml` matches `<parent>`. If that parent is published independently and should not be read from the checkout, choose `<relativePath/>`.

### Case C: Local POM Was Edited, but Child Still Uses Repository Version

The child likely contains `<relativePath/>`, causing Maven 3 to ignore the local parent file even though it exists. In that case, the child uses the cached/repository artifact matching the GAV. Check your intent: to test local parent edits within the checkout, set the right `relativePath`; to remain pinned to released versions, keep it empty and bump/publish a new version when changing the parent.

### Case D: Project Builds on Your Machine, but CI Fails

Your machine may have already run `mvn install` for the parent or has the parent file sitting beside the child. CI may check out only the child or start with an empty local repository. Thus, a `Non-resolvable parent POM` error in CI does not mean Maven is looking up the wrong name: CI may **lack the parent in both the filesystem and any accessible repository**.

The solution depends on the design: check out the full parent–child layout, publish the parent POM to a CI-accessible repository, or configure appropriate settings/mirrors and credentials. Do not rely on a personal local repository as part of a reproducible build.

## 10. Step-by-Step Troubleshooting

1. **Record the Maven version** with `mvn -version`; parent lookup behavior has differences between Maven 3 and 4.
2. **Open the exact child POM**; check `<parent>`, its three coordinates, and `<relativePath>`. Note clearly whether the element is omitted or empty.
3. **Evaluate the path starting from the child POM**, not from the terminal's working directory. Verify whether the file there exists, has `packaging=pom`, and has the right GAV.
4. **If looking up via a repository**, check whether the parent GAV has been installed/deployed, whether the repository URL is right, whether settings profiles are active, and whether mirrors/credentials work. For the default local repository, check the directory matching the GAV.
5. **Run Maven with clearer error output**, but only after verifying POM location:

~~~bash
mvn -f app/pom.xml validate -e
mvn -f app/pom.xml validate -X
~~~

`-e` prints stack traces when needed; `-X` prints very verbose debug logs, helpful for inspecting repository/model resolution. In the example, run these from `training-parent/`. When a parent cannot be resolved, even `validate` will stop because Maven must build the model first.

6. **Once the parent resolves successfully**, inspect the effective POM:

~~~bash
mvn -f app/pom.xml help:effective-pom -Doutput=effective-pom.xml
~~~

Open the actual output file to verify `groupId`, `version`, `maven.compiler.release`, and plugins inherited by the child. Where the output file is written can depend on the module directory/plugin invocation; do not assume its path without checking the log. The Help Plugin may require internet access on first run.

7. If you need to inspect Maven's repository settings and active profiles, run `mvn help:effective-settings` inside a Maven project whose model can already be built; while the child still fails parent resolution, inspect `settings.xml` directly or run the goal in a valid standalone project.

### Error and Remediation Table

| Error / Symptom | Common Cause | Targeted Fix |
| --- | --- | --- |
| `Non-resolvable parent POM` | No parent with matching GAV at path or repository | Cross-check GAV, `relativePath`, local cache, and remotes |
| `parent.relativePath points at wrong local POM` | File at `relativePath` is a different POM or wrong version | Point to right file, update GAV if intentional, or disable local lookup |
| `parent.relativePath points at no local POM` | Invalid path or empty `relativePath`, plus repository failure | If parent is in checkout, fix path; if published, check repository |
| Parent version wrong even though file exists | `<parent><version>` differs from local POM's version | Sync version/path; do not try to force Maven to accept a mismatched POM |
| `Could not find artifact ... :pom:...` | Parent POM not installed/deployed or repo lacks that version | Install/deploy the right POM and GAV; configure repository |
| `401 Unauthorized` / `403 Forbidden` | Repository requires authentication | Check credentials in settings, server ID, and permissions |
| `Unknown host` / timeout / TLS error | Network, DNS, proxy, certificate, or mirror issue | Check network, proxy, CA/JDK truststore, and repo config |
| Offline build cannot find parent | Parent missing from local repo and no usable local POM | Populate cache or build online; check `relativePath` |
| Running from another directory makes `relativePath` seem broken | Confused `relativePath` base path with working directory | Compute relative to child POM; use `-f` and paths consistently |
| Edited local parent POM but see no changes | Child uses `<relativePath/>` or cached repository parent | Check resolution mode; publish a new version when using repositories |
| Root build succeeds, standalone child build fails | Reactor contains parent/modules, but standalone checkout lacks needed POMs | Ensure parent is published or checkout layout includes required files |
| Child builds, but `mvn package` at root produces no child JAR | Root only serves as `<parent>`/POM packaging and lacks `<modules>` | Add aggregation if wanting to build modules from root; do not confuse with inheritance |
| Inheritance cycle / invalid model error | Parent circularly references child or malformed POM structure | Trace consecutive `<parent>` tags and break the cycle |

**Do not "fix" issues by wiping the entire `~/.m2/repository`** as a first step. That destroys caches across projects, forces re-downloading plugins/dependencies, and does not fix GAV or `relativePath` mistakes. Isolate the exact parent artifact, metadata, and active repository first.

## 11. Self-Check Questions

**Question 1.** `app/pom.xml` has no `relativePath` element. Where is the parent expected if the layout is `root/app/pom.xml`?  
**Answer:** Maven 3 tries `root/pom.xml` (equivalent to `../pom.xml` relative to the child POM), validates GAV, and falls back to repositories if needed.

**Question 2.** How does writing `<relativePath/>` differ from omitting the element?  
**Answer:** Omitting uses the default `../pom.xml`; empty skips filesystem parent lookup in Maven 3 and resolves by coordinates via repositories.

**Question 3.** Parent is at `workspace/parent-config/pom.xml`, child is at `workspace/application/pom.xml`. How do you write `relativePath`?  
**Answer:** `<relativePath>../parent-config/pom.xml</relativePath>`.

**Question 4.** `relativePath` points to the right file, yet the parent has `version=2.0.0` while the child asks for `1.0.0`. Does Maven inherit 2.0.0?  
**Answer:** No, the local file fails the GAV check; Maven must find parent 1.0.0 via repositories or you must update the child configuration intentionally.

**Question 5.** The parent was `mvn install`ed on a laptop, while CI has an empty local repo and `<relativePath/>`. What happens?  
**Answer:** CI must download the parent from a configured, accessible remote repository; if unavailable there, parent resolution fails.

**Question 6.** Root has `<modules>` pointing to `app`, but `app` has no `<parent>`. Does `app` inherit properties from root?  
**Answer:** Not by default. `<modules>` sets up aggregation; inheritance requires `<parent>` in the child.

**Question 7.** Can a project use a parent POM from a remote repository while still referencing dependencies in the child POM?  
**Answer:** Yes. The parent defines inheritable build configuration; the child's dependencies are artifacts for compile/runtime/test. The two mechanisms serve different purposes.

## 12. Checklist When Configuring a Parent in Real Projects

- The parent POM has `pom` packaging and stable, clearly verifiable **groupId:artifactId:version** coordinates.
- The child declares the exact three coordinates in `<parent>`, without trying to use `relativePath` as a substitute.
- If the parent lives in the same checkout, use the default `../pom.xml` or a custom path **relative to the child POM**.
- If the parent is published independently, consider `<relativePath/>` to avoid picking up an unintended parent on the filesystem, and ensure the repository holds the published POM.
- Do not confuse `relativePath` with `<modules>`, dependency paths, or the local Maven repository path.
- Test standalone builds on CI/clean environments: the parent must exist in the checkout or an accessible repository/mirror; do not rely on personal local caches.
- When changing a published parent, bump the version and track compatibility; do not rely on overwriting an old release.
- After resolution succeeds, inspect the effective POM to confirm that inherited properties, `dependencyManagement`/`pluginManagement`, and configuration are actually active.

## Official Documentation

1. [Apache Maven — POM Reference: Inheritance and relativePath](https://maven.apache.org/pom.html)
2. [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
3. [Apache Maven — Parent model, Maven 3](https://maven.apache.org/ref/3-LATEST/xref/org/apache/maven/model/Parent.html)
4. [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
5. [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
6. [Apache Maven — Configuring Maven and localRepository](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
7. [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
